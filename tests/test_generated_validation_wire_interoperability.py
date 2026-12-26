"""Cross-language offline generated TestClient wire interoperability."""
import base64
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from quantai.paper.model import canonical
from quantai.research.validation_change_control import digest

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT/"tests/fixtures"
SCHEMA = FIX/"generated_validation_openapi_v1.json"
PIN = "eef4e31838f47dea5ad5d6d14dc3d0092ab4a778fcc0d2582c0dad32385085af"
PYTHON = ROOT/"scripts/capture_generated_validation_wire.py"
NODE = ROOT/"scripts/verify_generated_validation_wire.cjs"


def python_capture(output):
    proc = subprocess.run([
        sys.executable, str(PYTHON), "--fixtures", str(FIX), "--openapi", str(SCHEMA),
        "--openapi-sha256", PIN, "--output-dir", str(output),
    ], cwd=ROOT, check=True, capture_output=True, encoding="utf-8", timeout=60)
    return json.loads(proc.stdout)


@pytest.fixture(scope="module")
def generated(tmp_path_factory):
    out = tmp_path_factory.mktemp("wire-generated")/"capture"
    summary = python_capture(out)
    assert summary["generated_families"] == 4 and summary["external_network_used"] is False
    return out


@pytest.fixture
def wire(generated, tmp_path):
    out = tmp_path/"capture"
    shutil.copytree(generated, out)
    return out


def node_review(folder, *extra, schema=SCHEMA, schema_pin=PIN, capture_pin=None, expectation_pin=None, check=True):
    capture = folder/"wire-capture.json"
    expected = folder/"sdk-expectations.json"
    return subprocess.run([
        "node", str(NODE), "--schema", str(schema), "--schema-sha256", schema_pin,
        "--capture", str(capture), "--capture-sha256", capture_pin or digest(capture.read_bytes()),
        "--expectations", str(expected), "--expectations-sha256", expectation_pin or digest(expected.read_bytes()),
        *map(str, extra),
    ], cwd=ROOT, check=check, capture_output=True, timeout=60)


def edit_record(folder, family, field, value):
    target = folder/"wire-capture.json"
    body = json.loads(target.read_bytes())
    row = next(r for r in body["records"] if r["family"] == family)
    row[field] = value
    target.write_bytes(canonical(body)+b"\n")


def replaced_wire(folder, family, raw, kind="response"):
    (folder/f"{family}-{kind}.json").write_bytes(raw)
    edit_record(folder, family, kind+"_sha256", digest(raw))


def test_actual_two_independent_python_captures_node_exact_replay(generated, tmp_path):
    second = tmp_path/"second"
    python_capture(second)
    assert {p.name: p.read_bytes() for p in generated.iterdir()} == {
        p.name: p.read_bytes() for p in second.iterdir()
    }
    first = node_review(generated).stdout
    other = node_review(second).stdout
    assert first == other
    review = json.loads(first)
    assert len(review["families"]) == 4
    assert all(row["exact_expected_receipt_bytes_matched"] for row in review["families"])
    assert not any(review["assertions"].values())
    for row in review["families"]:
        expected = json.loads((generated/"sdk-expectations.json").read_bytes())["families"][row["family"]]
        for key in ("native_receipt_sha256", "preflight_sha256", "redacted_summary_sha256", "request_sha256"):
            assert row[key] == expected[key]
    claimed = review.pop("content_sha256")
    assert claimed == digest(canonical(review))


def test_node_no_overwrite_and_verify_review(wire, tmp_path):
    out = tmp_path/"review.json"
    raw = node_review(wire, "--write-review", out).stdout
    assert out.read_bytes() == raw
    assert node_review(wire, "--write-review", out, check=False).returncode != 0
    result = json.loads(node_review(wire, "--verify-review", out, "--expected-review-sha256", digest(raw)).stdout)
    assert result == {"verified": True, "review_sha256": digest(raw)}


@pytest.mark.parametrize("field,value", [
    ("units", "percent"), ("native_status", "support_withheld"), ("source_sha256", "0"*64),
    ("metadata_sha256", "0"*64), ("trade_authorized", True), ("actual_customer_data_used", True),
    ("raw_source", "PRIVATE_SECRET_VALUE"),
])
def test_repinned_response_envelope_tamper_refused(wire, field, value):
    response = json.loads((wire/"strategy-response.json").read_bytes())
    response[field] = value
    replaced_wire(wire, "strategy", canonical(response))
    result = node_review(wire, check=False)
    assert result.returncode == 2
    assert b"PRIVATE_SECRET_VALUE" not in result.stderr


@pytest.mark.parametrize("part", ["native_receipt", "preflight", "redacted_summary"])
def test_resealed_decoded_receipt_rejected_by_independent_expectation(wire, part):
    response = json.loads((wire/"strategy-response.json").read_bytes())
    raw = base64.b64decode(response[part+"_base64"])+b" "
    response[part+"_base64"] = base64.b64encode(raw).decode()
    response[part+"_sha256"] = digest(raw)
    replaced_wire(wire, "strategy", canonical(response))
    assert node_review(wire, check=False).returncode == 2


def test_noncanonical_base64_refused_even_same_decoded_bytes(wire):
    response = json.loads((wire/"strategy-response.json").read_bytes())
    response["native_receipt_base64"] += "\n"
    replaced_wire(wire, "strategy", canonical(response))
    assert node_review(wire, check=False).returncode == 2


@pytest.mark.parametrize("change", ["duplicate", "nonfinite", "invalid_utf8", "bom", "extra"])
def test_strict_wire_json_refusal(wire, change):
    raw = (wire/"strategy-response.json").read_bytes()
    if change == "duplicate":
        raw = raw.replace(b'"family":', b'"family":"PRIVATE_SECRET_VALUE","family":', 1)
    elif change == "nonfinite":
        raw = raw.replace(b'"actual_customer_data_used":false', b'"actual_customer_data_used":NaN', 1)
    elif change == "invalid_utf8":
        raw = b"\xff"+raw
    elif change == "bom":
        raw = b"\xef\xbb\xbf"+raw
    else:
        raw += b"{}"
    replaced_wire(wire, "strategy", raw)
    assert node_review(wire, check=False).returncode == 2


def test_changed_request_even_repinned_expected_refused(wire):
    raw = (wire/"strategy-request.json").read_bytes()
    obj = json.loads(raw)
    obj["basis"] = "gross"
    changed = canonical(obj)
    replaced_wire(wire, "strategy", changed, "request")
    # A re-pinned expectation does not widen the fixed reviewed request.
    path = wire/"sdk-expectations.json"
    body = json.loads(path.read_bytes())
    body["families"]["strategy"]["request_sha256"] = digest(changed)
    path.write_bytes(canonical(body)+b"\n")
    assert node_review(wire, check=False).returncode == 2


def test_wrong_native_input_even_resealed_response_and_expectation_refused(wire):
    response = json.loads((wire/"strategy-response.json").read_bytes())
    obj = json.loads(base64.b64decode(response["native_receipt_base64"]))
    obj["input"]["sha256"] = "0"*64
    raw = canonical(obj)+b"\n"
    response["native_receipt_base64"] = base64.b64encode(raw).decode()
    response["native_receipt_sha256"] = digest(raw)
    replaced_wire(wire, "strategy", canonical(response))
    expected = wire/"sdk-expectations.json"
    body = json.loads(expected.read_bytes())
    body["families"]["strategy"]["native_receipt_sha256"] = digest(raw)
    expected.write_bytes(canonical(body)+b"\n")
    assert node_review(wire, check=False).returncode == 2


@pytest.mark.parametrize("field,value", [("request_file","../private.json"), ("status_code",201),
                                         ("cache_control","public"), ("family","unknown")])
def test_repinned_capture_role_or_header_refused(wire, field, value):
    edit_record(wire, "strategy", field, value)
    assert node_review(wire, check=False).returncode == 2


def test_independent_pins_and_reviewed_schema(wire, tmp_path):
    assert node_review(wire, capture_pin="0"*64, check=False).returncode == 2
    assert node_review(wire, expectation_pin="0"*64, check=False).returncode == 2
    bad = tmp_path/"schema.json"
    raw = SCHEMA.read_bytes()+b" "
    bad.write_bytes(raw)
    assert node_review(wire, schema=bad, schema_pin=digest(raw), check=False).returncode == 2


def test_report_no_native_values_or_network(wire):
    raw = node_review(wire).stdout
    for value in (b"2026-01-02", b"0.005", b"native_receipt_base64", b"nav_base_minor",
                  b"PRIVATE_SECRET_VALUE", b"strategy_return"):
        assert value not in raw
    # Explicit network-call tripwire, including native global fetch, in Node.
    source = """
const fs=require('node:fs'), p=require('node:path');
for(const m of ['node:http','node:https','node:net']) {
 const x=require(m);
 for(const name of ['request','get','connect','createConnection']) if(typeof x[name]==='function') x[name]=()=>{throw Error('network forbidden')};
}
global.fetch=()=>{throw Error('network forbidden')};
const verifier=require(process.argv[1]);
const folder=process.argv[2], schema=process.argv[3];
const hash=f=>verifier.sha(fs.readFileSync(f));
const capture=p.join(folder,'wire-capture.json'), expectations=p.join(folder,'sdk-expectations.json');
process.stdout.write(verifier.review({schema,schemaSha:hash(schema),capture,captureSha:hash(capture),expectations,expectationsSha:hash(expectations)}));
"""
    proc = subprocess.run(["node", "-e", source, str(NODE), str(wire), str(SCHEMA)],
                          cwd=ROOT, check=True, capture_output=True, timeout=60)
    assert proc.stdout == raw


def test_reserved_output_basename_refused(wire, tmp_path):
    assert node_review(wire, "--write-review", tmp_path/"CON.json", check=False).returncode == 2
