"""Generated multi-run status exchange and strict hostile import controls."""
import json
from pathlib import Path

import pytest

from quantai import sdk_local_jobs as jobs
from quantai import sdk_status_exchange as exchange
from quantai.paper.model import canonical
from quantai.research.validation_change_control import digest

ROOT = Path(__file__).parent


def generated(root):
    from runpy import run_path
    make = run_path(str(ROOT/"test_sdk_local_jobs.py"))["make_case"]
    root.mkdir()
    first, pin1 = make(root/"input-a")
    out1 = root/"output-a"
    result1 = jobs.run(first, pin1, out1)
    second, _ = make(root/"input-b")
    doc = json.loads(second.read_bytes())
    doc["jobs"] = [doc["jobs"][3], doc["jobs"][8], doc["jobs"][6]]
    portfolio = second.parent/"portfolio-data.json"
    p = json.loads(portfolio.read_bytes())
    p["positions"][0]["mark"] = None
    payload = canonical(p)
    portfolio.write_bytes(payload)
    doc["jobs"][0]["source"]["sha256"] = digest(payload)
    doc["jobs"][0]["output"] = "redacted_only"
    raw = canonical(doc)+b"\n"
    second.write_bytes(raw)
    out2 = root/"output-b"
    result2 = jobs.run(second, digest(raw), out2)
    folder = root/"exchange-input"
    folder.mkdir()
    (folder/"run-a.json").write_bytes((out1/jobs.COMPLETE).read_bytes())
    (folder/"run-b.json").write_bytes((out2/jobs.COMPLETE).read_bytes())
    manifest = canonical({"schema": exchange.SOURCE_SCHEMA, "runs": [
        {"file": "run-b.json", "completion_sha256": result2["job_run_sha256"]},
        {"file": "run-a.json", "completion_sha256": result1["job_run_sha256"]},
    ]})+b"\n"
    index = folder/"index.json"
    index.write_bytes(manifest)
    return index, digest(manifest)


@pytest.fixture
def case(tmp_path):
    return generated(tmp_path/"generated")


def typed(case):
    raw, contract = exchange.compose(*case)
    return raw, contract, exchange.import_rows(raw, digest(raw), contract, digest(contract))


def test_actual_multi_run_exchange(case, tmp_path):
    a, b, rows = typed(case)
    assert len(rows) == 15
    assert len({r.run_ref for r in rows}) == 2
    assert sorted({r.status for r in rows}) == sorted({
        "native_descriptive_receipt_completed", "native_result_withheld_or_mismatch",
        "preflight_blocked", "job_refused", "preflight_only_completed", "rights_review_required",
    })
    assert sum(r.private_native_retained for r in rows) == 1
    assert sum(r.native_status == "support_withheld" for r in rows) == 1
    assert exchange._csv(rows) == a
    output = tmp_path/"exchange"
    summary = exchange.export(*case, output)
    assert summary["run_count"] == 2 and summary["job_count"] == 15
    assert not summary["artifact_bytes_verified"] and not summary["source_replayed"]
    assert (output/exchange.CSV).read_bytes() == a and (output/exchange.CONTRACT).read_bytes() == b
    assert exchange.inspect(output/exchange.CSV, summary["csv_sha256"], output/exchange.CONTRACT,
                            summary["contract_sha256"]) == rows
    result = exchange.verify(*case, output/exchange.CSV, summary["csv_sha256"], output/exchange.CONTRACT,
                             summary["contract_sha256"])
    assert result["exact_completion_recomposition"]


def test_canonical_twice_no_overwrite(case, tmp_path):
    a, b, _ = typed(case)
    assert exchange.compose(*case) == (a, b)
    target = tmp_path/"out"
    exchange.export(*case, target)
    with pytest.raises(FileExistsError):
        exchange.export(*case, target)
    assert (target/exchange.CSV).read_bytes() == a and (target/exchange.CONTRACT).read_bytes() == b


def test_private_fields_not_exported(case):
    raw, contract, rows = typed(case)
    for token in (b"PrivateStrategyName", b"strategy-data.txt", b"2026-01-02", b"0.005",
                  b"native_receipt_sha256", b"preflight_receipt_sha256", b"nav_base_minor", b"PRIVATE_SECRET"):
        assert token not in raw and token not in contract
    assert all(r.run_ref.startswith("sha256:") for r in rows)
    obj = json.loads(contract)
    assert all(v is False for v in obj["assertions"].values())
    assert obj["columns"] == exchange._columns()


def reframe(csv, contract, mutate=None):
    obj = json.loads(contract)
    del obj["content_sha256"]
    obj["csv_sha256"] = digest(csv)
    obj["csv_bytes"] = len(csv)
    obj["row_count"] = max(0, len(csv.splitlines())-1)
    if mutate:
        mutate(obj)
    return canonical({**obj, "content_sha256": digest(canonical(obj))})+b"\n"


def reject(raw, contract):
    with pytest.raises(ValueError):
        exchange.import_rows(raw, digest(raw), contract, digest(contract))


@pytest.mark.parametrize("change", ["duplicate", "missing", "swapped", "formula", "header", "crlf", "bom",
                                    "extra_column", "bad_bool", "bad_ordinal", "financial_field"])
def test_repin_malformed_csv_refused(case, change):
    a, b, _ = typed(case)
    lines = a.decode().splitlines()
    if change == "duplicate":
        lines.insert(2, lines[1])
    elif change == "missing":
        lines.pop(1)
    elif change == "swapped":
        lines[1], lines[2] = lines[2], lines[1]
    elif change == "formula":
        cells = lines[1].split(",")
        cells[0] = "=HYPERLINK(\"private\")"
        lines[1] = ",".join(cells)
    elif change == "header":
        lines[0] = lines[0].replace("artifact_count", "financial_score")
    elif change == "extra_column":
        lines[1] += ",extra"
    elif change == "bad_bool":
        cells = lines[1].split(",")
        cells[8] = "True"
        lines[1] = ",".join(cells)
    elif change == "bad_ordinal":
        cells = lines[1].split(",")
        cells[1] = "01"
        lines[1] = ",".join(cells)
    elif change == "financial_field":
        cells = lines[1].split(",")
        cells[9] = "0.99"
        lines[1] = ",".join(cells)
    changed = ("\n".join(lines)+"\n").encode("ascii")
    if change == "crlf":
        changed = changed.replace(b"\n", b"\r\n")
    if change == "bom":
        changed = b"\xef\xbb\xbf"+changed
    reject(changed, reframe(changed, b))


@pytest.mark.parametrize("column,value", [(5, "native_descriptive_receipt_completed"), (8, "true"),
                                         (10, "3"), (11, "true"), (9, "none")])
def test_denied_job_status_invariants(case, column, value):
    a, b, rows = typed(case)
    lines = a.decode().splitlines()
    idx = next(i for i, row in enumerate(rows, 1) if row.status == "job_refused"
               and row.preflight_status == "not_run")
    cells = lines[idx].split(",")
    cells[column] = value
    lines[idx] = ",".join(cells)
    changed = ("\n".join(lines)+"\n").encode()
    reject(changed, reframe(changed, b))


@pytest.mark.parametrize("mutation", [
    lambda d: d.update(schema_version=2),
    lambda d: d["columns"][0].update(meaning_or_unit="private_financial_metric"),
    lambda d: d["assertions"].update(artifact_bytes_verified=True),
    lambda d: d["runs"][0].update(declared_jobs=1),
    lambda d: d["runs"].append(d["runs"][0]),
    lambda d: d.update(limitations=["arbitrary private text"]),
])
def test_repin_incompatible_contract_refused(case, mutation):
    a, b, _ = typed(case)
    reject(a, reframe(a, b, mutation))


def test_independent_input_pins(case):
    a, b, _ = typed(case)
    with pytest.raises(ValueError):
        exchange.import_rows(a, "0"*64, b, digest(b))
    with pytest.raises(ValueError):
        exchange.import_rows(a, digest(a), b, "0"*64)
    with pytest.raises(ValueError):
        exchange.compose(case[0], "0"*64)


@pytest.mark.parametrize("change", ["path", "duplicate", "wrong_pin"])
def test_source_index_refusal(case, change):
    path, _ = case
    doc = json.loads(path.read_bytes())
    if change == "path":
        doc["runs"][0]["file"] = "../private.json"
    elif change == "duplicate":
        doc["runs"][1]["completion_sha256"] = doc["runs"][0]["completion_sha256"]
    else:
        doc["runs"][0]["completion_sha256"] = "0"*64
    raw = canonical(doc)+b"\n"
    path.write_bytes(raw)
    with pytest.raises(ValueError):
        exchange.compose(path, digest(raw))


def test_completion_only_no_job_artifact_or_source_replay(case, monkeypatch, tmp_path):
    import socket
    def refuse(*args, **kwargs):
        pytest.fail("unexpected native/source/network operation")
    monkeypatch.setattr(jobs, "compose", refuse)
    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.setattr(socket, "getaddrinfo", refuse)
    result = exchange.export(*case, tmp_path/"out")
    assert result["job_count"] == 15 and not result["source_replayed"]


def test_exact_recomposition_rejects_new_valid_but_unrelated_contract(case, tmp_path):
    a, b, _ = typed(case)
    c = reframe(a, b, lambda d: d.update(source_index_sha256="0"*64))
    csv, contract = tmp_path/"status.csv", tmp_path/"contract.json"
    csv.write_bytes(a)
    contract.write_bytes(c)
    # The import contract is structurally well-formed; independent source
    # recomposition correctly rejects its unrelated declared index.
    assert len(exchange.inspect(csv, digest(a), contract, digest(c))) == 15
    with pytest.raises(ValueError):
        exchange.verify(*case, csv, digest(a), contract, digest(c))


def test_future_sdk_error_does_not_expand_v1_contract(case, monkeypatch):
    from quantai import local_validation_sdk as sdk
    a, b, rows = typed(case)
    monkeypatch.setitem(sdk.ERRORS, "future_unreviewed_code", "future")
    lines = a.decode().splitlines()
    idx = next(i for i, row in enumerate(rows, 1) if row.status == "job_refused")
    cells = lines[idx].split(",")
    cells[9] = "future_unreviewed_code"
    lines[idx] = ",".join(cells)
    changed = ("\n".join(lines)+"\n").encode()
    reject(changed, reframe(changed, b))
